module engine_236836 (
    input clk,
    input rst_n,
    input en,
    output reg [3:0] count,
    output wrap
);
  wire last = (count == 4'd0);
  always @(posedge clk) begin
    if (!rst_n) begin count <= 4'd11; end
    else begin
      if (en) count <= last ? 4'd11 : count - 1'b1;
    end
  end
  assign wrap = last;
endmodule
