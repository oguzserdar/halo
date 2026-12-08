module core_77f6b0 (
    input clk,
    input rst_n,
    input en,
    input din,
    output reg [6:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 7'd0;
    else if (en) q <= {q[5:0], din};
  end
endmodule
