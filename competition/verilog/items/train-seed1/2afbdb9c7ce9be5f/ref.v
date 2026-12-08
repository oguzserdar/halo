module core_a04238 (
    input clk,
    input rst_n,
    input en,
    output reg [3:0] count,
    output wrap
);
  reg t;
  wire last = (count == 4'd11);
  always @(posedge clk) begin
    if (!rst_n) begin count <= 4'd0; t <= 1'b0; end
    else begin
      t <= en && last;
      if (en) count <= last ? 4'd0 : count + 1'b1;
    end
  end
  assign wrap = t;
endmodule
