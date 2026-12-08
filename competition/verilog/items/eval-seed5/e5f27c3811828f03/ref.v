module stage_b88eb3 (
    input clk,
    input reset,
    input [1:0] ctl,
    output [1:0] flags
);
  reg [1:0] st;
  reg [1:0] o;
  always @(posedge clk) begin
    if (reset) st <= 2'd0;
    else
      case (st)
        2'd0: case (ctl) 2'd0: st <= 2'd2; 2'd1: st <= 2'd0; 2'd2: st <= 2'd0; 2'd3: st <= 2'd1; endcase
        2'd1: case (ctl) 2'd0: st <= 2'd0; 2'd1: st <= 2'd0; 2'd2: st <= 2'd2; 2'd3: st <= 2'd0; endcase
        2'd2: case (ctl) 2'd0: st <= 2'd2; 2'd1: st <= 2'd2; 2'd2: st <= 2'd2; 2'd3: st <= 2'd0; endcase
        default: st <= 2'd0;
      endcase
  end
  always @* begin
    case (st)
      2'd0: o = 2'd1;
      2'd1: o = 2'd2;
      2'd2: o = 2'd0;
      default: o = 2'd0;
    endcase
  end
  assign flags = o;
endmodule
