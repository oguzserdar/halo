module block_8f2baa (
    input clk,
    input rst_n,
    input en,
    output reg [3:0] count,
    output wrap
);
  wire last = (count == 4'd0);
  always @(posedge clk) begin
    if (!rst_n) begin count <= 4'd8; end
    else begin
      if (en) count <= last ? 4'd8 : count - 1'b1;
    end
  end
  assign wrap = last;
endmodule
