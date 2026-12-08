module logic_713f49 (
    input clk,
    input rst_n,
    input en,
    output reg [1:0] count,
    output wrap
);
  wire last = (count == 2'd3);
  always @(posedge clk) begin
    if (!rst_n) begin count <= 2'd0; end
    else begin
      if (en) count <= last ? 2'd0 : count + 1'b1;
    end
  end
  assign wrap = last;
endmodule
